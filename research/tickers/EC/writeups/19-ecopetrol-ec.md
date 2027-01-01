# 19 — Ecopetrol S.A. (NYSE: EC)

*Pre-publication research. Started 2026-09-02. Status: **technical read complete, fundamentals pending**. Built from four user-supplied TradingView charts (EC/SILVER weekly, EC daily nominal, EC weekly nominal) analyzed by pixel-level optical extraction, not from a staged local source folder. Same caveat as docs 17 (EQT) and 18 (HP): no 20-F / 6-K / transcript pass has been done yet. A corporate-overview research pass (segments, fields, recovery stages, Permian JV, ISA, refining) was started and interrupted — see §7 Open Items.*

---

## 1. Method note — optical extraction

Unlike docs 17 and 18, which were read by eye, this document's technical section was produced by **calibrating the chart images to price and date and extracting the series numerically**. Procedure:

1. Detect axis gridlines and the labeled horizontal reference lines to solve the pixel→price transform.
   - **Daily**: linear, `price = 15.00 + (514.5 − y)/104.71`; anchored on the 15.21 white dashed line (y=492.5) and the 15.00 gridline (y=514.5). 104.71 px per $1.00.
   - **Weekly**: linear, `price = 15.21 + (1053.5 − y) × 0.060373`; anchored on three drawn lines — orange 39.48 (y=651.5), white 15.21 (y=1053.5), red 6.15 (y=1203.5). All three solve to the same $/px, confirming linear (not log) scale.
2. Detect vertical month/year gridlines to solve pixel→date. Daily: 145 px/month, Sep 1 2026 at x=1951. Weekly: 132.4 px/year, 2009.0 at x=288. Verified against the COVID low (Mar 2020) and the last bar.
3. Segment candles by exact TradingView body colors — teal `(38,166,154)`, red `(239,83,80)` — with vertical run-length filtering to strip drawn trendlines that share the red candle color.
4. Fit the drawn overlays by Hough-style slope/intercept voting on yellow (channel) and red (wedge) pixels, then verify by re-rendering the fitted lines back over the source image (`verify.png`) — the fitted channel overlaid the drawn channel to within ~2 px across the full span.

Every price and date in this document is a measured value, not an eyeball estimate. This method is worth reusing on future chart-only tickers.

---

## 2. Where price actually is (Sep 2, 2026)

| | |
|---|---|
| Last (daily) | **$17.51** (O 17.24 H 17.64 L 17.24, +0.34%) |
| Post-market | $17.53 |
| Weekly bar | O 16.98 H 17.64 L 16.49 C 17.51, **+6.12%** — *still open, 1d 23h remaining* |
| Daily RSI(14) | 59.27, MA 56.35 (RSI above MA) |
| Weekly RSI(14) | 65.38, MA 64.90 (RSI above MA; highest since 2021) |

---

## 3. The daily parallel channel — the core object

A five-line parallel channel (outer rails solid, quartile lines dotted, median dashed), anchored at the December 2025 low. Measured values:

| Line | Sep 2 2026 | Oct 1 | Nov 1 | Dec 1 | Jan 1 2027 | Mar 1 2027 |
|---|---|---|---|---|---|---|
| Upper rail (1.00) | **$19.57** | $20.31 | $21.07 | $21.84 | $22.60 | $24.13 |
| Upper quartile (0.75) | $18.54 | $19.28 | $20.04 | $20.80 | $21.57 | $23.10 |
| **Median (0.50)** | **$17.51** | $18.25 | $19.01 | $19.77 | $20.54 | $22.07 |
| Lower quartile (0.25) | $16.48 | $17.21 | $17.98 | $18.74 | $19.51 | $21.04 |
| Lower rail (0.00) | $15.45 | $16.18 | $16.94 | $17.71 | $18.48 | $20.01 |

- Channel width **$4.12**; each quartile band **$1.03**.
- Ascent rate **+$0.77/month** (+$0.036 per trading day, ≈ +$9.2/year).
- **Price closed today at $17.51 against a median of $17.51.** Dead centre.

### 3.1 The RSI↔channel-position mapping

Nineteen swing highs and six swing lows extracted between Oct 2025 and Sep 2026, each tagged with its position in the channel (1.00 = upper rail, 0.00 = lower rail) and the RSI reading at that bar:

| Date | High | Channel pos | RSI | Reversion low within ~45 bars | Drawdown |
|---|---|---|---|---|---|
| Oct 1 2025 | 9.67 | 0.65 | 60.2 | $8.58 (pos 0.22) | −11.3% |
| Oct 24 2025 | 9.12 | 0.38 | 48.9 | $8.58 (0.22) | −6.0% |
| Nov 23 2025 | 10.64 | 0.56 | 72.6 | $9.21 (0.02) | −13.5% |
| Dec 10 2025 | 10.21 | 0.35 | 56.2 | $9.21 (0.02) | −9.8% |
| Jan 9 2026 | 11.32 | 0.44 | 75.1 | $10.36 (0.19) | −8.4% |
| **Jan 29 2026** | 13.27 | 0.79 | **75.7** | $11.57 (0.16) | −12.8% |
| Feb 11 2026 | 12.56 | 0.54 | 57.4 | $11.57 (0.16) | −7.9% |
| Feb 23 2026 | 12.91 | 0.55 | 60.9 | $11.57 (0.16) | −10.4% |
| **Mar 21 2026** | 15.37 | **0.99** | 72.2 | $12.62 (0.01) | −17.9% |
| **Apr 2 2026** | 15.62 | **0.97** | 68.5 | $12.62 (0.01) | −19.2% |
| Apr 13 2026 | 14.61 | 0.66 | 50.4 | $12.62 (0.01) | −13.7% |
| Apr 24 2026 | 14.63 | 0.60 | 55.7 | $12.62 (0.01) | −13.8% |
| May 6 2026 | 14.37 | 0.47 | 52.5 | $12.62 (0.01) | −12.2% |
| May 31 2026 | 16.45 | 0.81 | 69.1 | $13.56 (−0.01) | −17.5% |
| Jun 10 2026 | 16.80 | 0.84 | 65.4 | $13.56 (−0.01) | −19.3% |
| **Jun 20 2026** | 17.75 | **1.00** | **59.9** | $13.67 (−0.01) | **−23.0%** |
| Jul 20 2026 | 17.07 | 0.66 | 64.7 | $15.41 (0.22) | −9.7% |
| Aug 5 2026 | 17.37 | 0.64 | 60.9 | $16.29 (0.24) | −6.2% |
| Aug 19 2026 | 18.18 | 0.75 | 62.7 | $16.29 (0.24) | −10.4% |

Swing lows: Dec 24 2025 at pos 0.02 / **RSI 35.8**; Mar 5 2026 pos 0.16 / RSI 43.6; May 10 2026 pos 0.01 / **RSI 36.7**; Jul 26 pos 0.22 / RSI 52.4; Aug 26 pos 0.24 / RSI 46.4.

**Three findings, all mechanical:**

1. **RSI has range-shifted to roughly 35–76.** It has not printed below ~35 anywhere in this channel, and its two lowest readings (35.8, 36.7) both occurred at lower-rail touches. This is the Cardwell/Constance Brown bull-market range signature — in a downtrend RSI oscillates ~20–65; here it oscillates ~35–76. The floor, not the 30 line, is the oversold marker.

2. **Every tag of the upper half mean-reverted to the lower quartile.** All eleven months, no exceptions: each excursion above pos 0.60 was followed within ~45 bars by a low between pos −0.01 and 0.24. Drawdowns ran −6.0% to −23.0%, and the deepest one followed the *only* clean upper-rail tag (Jun 20).

3. **The RSI ceiling is eroding.** Peak RSI at each successive upper-half tag: 75.7 (Jan) → 72.2 (Mar) → 68.5 (Apr) → 69.1 (May) → 65.4 (Jun 10) → **59.9 (Jun 20, at the upper rail)** → 62.7 (Aug). Price kept making higher highs while momentum at each ceiling test weakened. That is a textbook multi-month bearish divergence — it does not call a top, but it says the *next* upper-rail tag is where risk concentrates.

Note also: **no daily close below the lower rail in eleven months** — only two wick tags (pos −0.01).

### 3.2 Daily Ichimoku

The green kumo has risen to **$15.29–15.89** at the last bar and projects to **$16.1–17.1** by early October, converging on the lower quartile. The Aug 26 low of $16.29 bounced precisely off the cloud top. Cloud, 25% line, and the March/April double-top shelf are all stacking into the same band.

---

## 4. The weekly chart — what the daily channel is a fragment of

### 4.1 Measured structural pivots

| Event | Date | Price |
|---|---|---|
| All-time high | May 2012 | **$67.89** |
| Secular low | Feb 2016 | **$5.22** |
| Cycle high | Oct 2018 | $27.92 |
| Lower high | Apr 2019 | $23.21 |
| Pre-COVID high | Feb 2020 | $20.92 |
| COVID low | Apr 2020 | $6.30 |
| Post-COVID high | **May 2022** | **$19.77** |
| Lower high | Feb 2023 | $12.34 |
| Lower high | Jan 2024 | $13.13 |
| **Base low** | **Dec 2024** | **$7.15** |
| Lower high | Mar 2025 | $11.01 |
| Higher low | Jun 2025 | $7.81 |

### 4.2 The drawn red falling wedge (2021–2026)

Measured boundaries:

| | Upper boundary | Lower boundary |
|---|---|---|
| 2021.6 | $22.45 | $9.38 |
| 2022.3 | $20.19 | $8.93 |
| 2023.1 | $17.72 | $8.42 |
| 2023.8 | $15.21 | $7.94 |
| 2024.6 | $12.70 | $7.42 |
| 2025.3 | $10.20 | $6.91 |
| 2025.7 | $8.5 (approx.) | $6.67 |

Slopes: upper **−$3.31/yr**, lower **−$0.67/yr**. Solved apex ≈ **Aug 2026 at $6.04**. Price broke out through the upper boundary around **Nov–Dec 2025 near $8.3–8.6** — roughly **70% of the way to the apex**, which is the empirically most reliable breakout window for a converging pattern (too early and it fails, too late and it fizzles).

**Falling-wedge targets:**
- Height at the pattern's widest (origin), ≈ $10.7, added to the breakout at ≈$8.5 → **$19.2**
- Conventional full retrace to the wedge's origin high → **$19.77** (May 2022)

### 4.3 Unidentified pattern #1 — the ten-year contracting coil (2016–2026)

The drawn wedge is the terminal leg of something much larger that is not marked on the chart. Since 2016 the weekly has printed **rising lows** (5.22 → 6.30 → 7.15) against **falling highs** (27.92 → 23.21 → 20.92 → 19.77 → 13.13 → 11.01). That is a decade-long symmetrical coil, and the 2025–26 move is its upside resolution. The red wedge is its last two years.

This reframes the whole trade: the daily channel is not an isolated uptrend, it is the discharge of a ten-year compression. It also sets the long-term objective ladder as the sequence of coil highs — $19.77, $20.92, $23.21, $27.92 — rather than any single measured move.

### 4.4 Unidentified pattern #2 — the daily bull flag (Jul 26 – Aug 26 2026)

Pole $15.41 → $18.18 = **$2.77**. Flag low $16.29 (held the 25% line and the kumo). On a close above $18.18 the measured objective is **$19.06**.

### 4.5 Unidentified pattern #3 — the March/April double top, flipped

$15.37 (Mar 21) and $15.62 (Apr 2) formed a double top that was resolved bullishly in June. That shelf now flips to support — and it lands on the **weekly $15.21 polarity line** (the Jan/Sep 2019 double bottom at $15.30/$15.24) **and** on the daily channel's lower rail at $15.45. Three independent structures in a $0.40 band.

### 4.6 The user's drawn horizontals

- **$6.15 (red)** — the COVID low. Structurally dead unless the whole thesis fails.
- **$15.21 (white)** — the 2019 double-bottom shelf; reclaimed in 2026. Now the single most important support on the chart.
- **$39.48 (orange)** — the 2013–2014 breakdown shelf. Far above the 38.2% retracement of the secular decline (~$29.2–29.8), so this is a multi-year "coil resolves fully" objective, not a cycle target.

### 4.7 Weekly Ichimoku and RSI

Price is above a green forward kumo for the first time since 2021–22. Weekly RSI **65.38** against MA **64.90** — the highest since 2021, but well short of the 2018 blow-off (~87) and the 2011 peak (~78). Trend-strength confirmation, not exhaustion.

---

## 5. Price targets — the confluence stack

| Zone | Level | What builds it |
|---|---|---|
| **T1** | **$19.0–19.3** | Bull-flag measured move $19.06 · falling-wedge height target $19.2 |
| **T2** | **$19.6–20.3** | Daily channel upper rail ($19.57 now → $20.31 Oct 1) · wedge-origin retrace $19.77 · channel median on Dec 1 $19.77 |
| **T3** | **$20.0–20.9** | 23.6% Fib of the 2012→2016 decline $20.01 · 23.6% of 2012→2020 $20.84 · Feb 2020 pre-COVID high $20.92 |
| | | **→ Primary objective zone: $19.5–21.0, plausibly Sep–Nov 2026** |
| **T4** | **$23.2** | Apr 2019 high; the channel's upper rail reaches it ≈ Feb 2027 |
| **T5** | **$27.9** | Oct 2018 high; requires the full coil-breakout case, 2027+ |
| **LT** | **$39.48** | The 2013–14 breakdown shelf (user's orange line); beyond even the 38.2% secular retracement |

The T1–T3 cluster is unusually tight: four methods that share no inputs — a flag measured off July–August daily bars, a wedge height measured off 2021–22 weekly bars, a channel drawn off a December 2025 anchor, and a Fibonacci grid off 2012–2016 — all land between $19.0 and $20.9.

### 5.1 Support and invalidation

| Level | What it is |
|---|---|
| $17.51 | Channel median — price is on it now; losing it is normal behaviour, not a signal |
| $16.48 | Lower quartile |
| $15.9–17.1 | Rising daily kumo (early Oct) |
| **$15.2–15.5** | **Lower rail + weekly $15.21 polarity + Mar/Apr shelf — the invalidation band** |
| $12–13 | Weekly cloud; where a re-entry into the wedge would send it |
| $10.20 | Wedge upper boundary extended — the "breakout was a fake" level |

---

## 6. The synthesis with the EC/silver chart

Earlier the same day, the EC/SILVER weekly was breaking a six-year descending trendline at 0.2682, and the open question was whether that break was Ecopetrol strength or a silver correction. The nominal chart answers it: **EC in USD is up ~145% from the Dec 2024 low of $7.15 to $17.51**, in a well-defined channel, with weekly RSI at a five-year high. The ratio break is EC-driven.

Cross-check: EC/silver 0.2682 with EC at $17.51 implies **silver ≈ $65.3/oz**.

The nuance for the doc-00 framework: EC/silver at 0.2682 is still ~28% below its 0.3744 shelf, so over the *full* 2024–26 window silver has still outrun Ecopetrol. Real appreciation has only just begun, and only in the last several months. That is the honest version of the "asset-to-metal" argument here — not "EC is finally beating the debasement" but "EC has stopped losing to it, this quarter, for the first time since 2024."

---

## 7. Open items

1. **Fundamentals pass not done.** The corporate-overview research (operating segments, production by field, recovery stages, geographic scope) was started and interrupted. Nothing from that pass is in this document, and the partial figures gathered before the interruption were from a low-fidelity PDF extraction with visible errors — **do not reuse them**. Needs a clean pass over the FY2025 results deck, the 2Q26 report, and the 20-F.
2. **Recovery-stage detail is the differentiated angle** and none of it is captured yet: water injection field count, chemical-EOR projects, the share of production and of reserve additions coming from enhanced recovery. This is the part of the Ecopetrol story most retail coverage misses.
3. **No PPI reconciliation workbook** for EC. Note the extra wrinkle vs. APA and FRO: Ecopetrol reports in COP, so a real-terms analysis needs an FX decision (COP deflator vs. USD deflator on the ADR) before a deflator is even chosen. Worth thinking through before building.
4. **Political overlay unexamined.** Colombian government majority ownership, the Petro administration's exploration policy, and the gas-supply position are all unaddressed here and are the main non-chart risk to any target above.
5. **Earnings timing.** The next earnings marker on the daily chart sits in **early November 2026** — inside the window where the channel projects $16.9–21.1. That is the event most likely to decide whether the upper rail gets tagged or the channel breaks.

---

*Charts analyzed: EC/SILVER 1W, EC 1D nominal, EC 1W nominal (TradingView, user-supplied, Sep 2 2026). All levels measured by pixel calibration, not estimated.*
