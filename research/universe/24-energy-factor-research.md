# Energy Universe Factor Research (energy-desk, III. Energy → Universe → Factor Research)

*Built 2027-01-01 from `data/universe/factors.json` (pipeline/universe_factors.py, run by the energy-universe workflow on the same Yahoo Finance daily adjusted closes as the universe metrics). Refreshes every weekday evening; the numbers below are the first run.*

**Sample:** 300 US-listed energy stocks (SEC SIC codes), 469 weeks from 2018-01-01 to 2026-12-21. 9 stale or erratic price series are excluded.

## Rank IC by horizon

Rank IC is the Spearman correlation between a signal and the return that followed, across stocks, each week. The t-statistics use non-overlapping dates only. The q-values are Benjamini–Hochberg across all 18 tests (6 signals × 3 horizons).

| Signal | 1 week | 4 weeks | 13 weeks | Sector-neutral, 4w | Q5−Q1 per 4 weeks (clipped) |
|---|---|---|---|---|---|
| 12-month momentum (skip 1 month) | +0.025 (t 2.64, q 0.030) | +0.031 (t 1.80, q 0.183) | +0.042 (t 1.11, q 0.422) | +0.020 | −0.19% (t −0.03) |
| 1-month reversal | −0.035 (t −4.39, q 0.0002) | −0.042 (t −3.92, q 0.0008) | −0.033 (t 0.76, q 0.563) | −0.051 | −2.34% (t −4.00) |
| Low volatility | +0.035 (t 3.55, q 0.002) | +0.050 (t 2.51, q 0.037) | +0.071 (t 1.61, q 0.213) | +0.035 | −1.17% (t −0.96) |
| Oil beta | −0.009 (t −0.62, q 0.604) | −0.024 (t −1.08, q 0.422) | −0.035 (t −0.72, q 0.563) | −0.002 | −0.15% (t −0.11) |
| Near 52-week high | +0.010 (t 1.00, q 0.443) | +0.018 (t 0.50, q 0.653) | +0.036 (t 0.10, q 0.918) | −0.001 | −2.31% (t −2.19) |
| Traded value (size proxy) | +0.028 (t 2.88, q 0.018) | +0.029 (t 1.63, q 0.213) | +0.034 (t 1.29, q 0.357) | +0.026 | −0.81% (t −1.05) |

## What holds up after the correction for 18 tests (q < 0.10)

- **1-month reversal** holds at 1 and 4 weeks, and the effect is stronger within sectors (−0.051). Energy stocks that rose most over the last month tended to lag over the next one.
- **Low volatility** holds at 1 and 4 weeks: calmer stocks more often beat volatile ones. The clipped quintile means go the other way (Q5−Q1 −1.17%), because a few very large winners among volatile names lift the mean. The IC counts how often a signal orders stocks correctly; the mean counts how much they moved.
- **Momentum** and **traded value** hold only at 1 week.
- **Oil beta** and **near the 52-week high** don't predict returns at any horizon.

## How much one factor explains

The first principal component of weekly returns explains **31%** of the universe's variation, and the first three explain **38%**. This is the two-year window to 2026-12-14, across 266 stocks with full data. Since 2020 the first component has ranged from 28% to 41%.

## Caveats (also in the file)

- **Survivorship:** the universe is today's listed companies. Companies that delisted since 2018 are missing, which flatters low-volatility and momentum results.
- **Weighting:** equal weights include small, thinly traded names.
- **Quintile clipping:** each week's forward returns are clipped at the 1st and 99th percentiles before averaging. Without that, a few extreme moves (often bad split adjustments in the feed) set every quintile's mean.
- **Costs:** no trading costs or borrowing constraints are included.
- This is descriptive research, not a signal to trade. Cite only with the sample size and the q-value.
