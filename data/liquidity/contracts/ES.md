# ES — E-mini S&P 500: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo ES=F).

## Where it trades
- Close 7,391.5 index points on 2026-12-30.
- Typical daily range (median, 60 sessions) 114.9 (1.55%); last session 113; last three sessions' swing 139.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -2.0% | 46 | -7.8% | 36 | not significant |
| large net settlement (drain) | event | -0.4% | 46 | +10.9% | 36 | not significant |
| large net settlement (drain) | post | +4.5% | 46 | +0.3% | 36 | not significant |
| large net paydown (add) | pre | +12.8% | 42 | +7.0% | 27 | not significant |
| large net paydown (add) | event | +29.8% | 42 | +4.8% | 26 | not replicated |
| large net paydown (add) | post | +19.3% | 42 | +7.6% | 26 | not replicated |
| tax due date | pre | -2.7% | 28 | +15.3% | 14 | too few to judge |
| tax due date | event | -6.1% | 28 | +14.0% | 14 | too few to judge |
| tax due date | post | +8.8% | 28 | +0.1% | 14 | too few to judge |
| quarter-end | pre | -8.0% | 22 | -22.6% | 9 | too few to judge |
| quarter-end | event | +11.2% | 22 | -3.1% | 9 | too few to judge |
| quarter-end | post | +19.2% | 22 | -9.1% | 9 | too few to judge |
| month-end | pre | +15.9% | 43 | +0.9% | 24 | not significant |
| month-end | event | +17.4% | 43 | +26.4% | 23 | replicated |
| month-end | post | +11.8% | 43 | +17.6% | 23 | not significant |
| FOMC decision | pre | -4.2% | 44 | -8.4% | 23 | not significant |
| FOMC decision | event | +27.8% | 44 | +23.3% | 23 | replicated |
| FOMC decision | post | +11.7% | 44 | +7.0% | 23 | not significant |
| buyback blackout turns heavy | pre |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | event |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | post |  | 0 |  | 0 | too few to judge |
| buyback window reopens | pre |  | 0 |  | 0 | too few to judge |
| buyback window reopens | event |  | 0 |  | 0 | too few to judge |
| buyback window reopens | post |  | 0 |  | 0 | too few to judge |
| scheduled drains (pooled) | pre | -0.7% | 73 | -0.6% | 43 | not significant |
| scheduled drains (pooled) | event | +2.7% | 73 | +14.8% | 43 | not significant |
| scheduled drains (pooled) | post | +10.1% | 73 | +3.0% | 43 | not significant |

## Next 10 sessions for this contract
- Thu 2026-12-31: Treasury settlement; Year-end, net +$61.7 bn (announced).
- Mon 2027-01-04: no scheduled event.
- Tue 2027-01-05: Treasury settlement, net -$3.8 bn (announced).
- Wed 2027-01-06: no scheduled event.
- Thu 2027-01-07: Treasury settlement, net +$9.9 bn (est.).
- Fri 2027-01-08: no scheduled event.
- Mon 2027-01-11: no scheduled event.
- Tue 2027-01-12: Treasury settlement, net -$0.9 bn (est.).
- Wed 2027-01-13: no scheduled event.
- Thu 2027-01-14: Treasury settlement, net +$8.8 bn (est.).

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.