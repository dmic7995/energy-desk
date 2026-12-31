# NQ — E-mini Nasdaq-100: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo NQ=F).

## Where it trades
- Close 27,819.2 index points on 2026-12-30.
- Typical daily range (median, 60 sessions) 694.1 (2.52%); last session 565; last three sessions' swing 652.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -0.5% | 46 | -7.3% | 36 | not significant |
| large net settlement (drain) | event | -3.8% | 46 | +14.2% | 36 | not significant |
| large net settlement (drain) | post | +3.3% | 46 | +0.8% | 36 | not significant |
| large net paydown (add) | pre | +15.9% | 42 | +7.3% | 27 | not significant |
| large net paydown (add) | event | +24.0% | 42 | +3.1% | 26 | not replicated |
| large net paydown (add) | post | +10.1% | 42 | +9.3% | 26 | not significant |
| tax due date | pre | -0.9% | 28 | +4.4% | 14 | too few to judge |
| tax due date | event | -8.0% | 28 | +10.6% | 14 | too few to judge |
| tax due date | post | +2.5% | 28 | +1.7% | 14 | too few to judge |
| quarter-end | pre | -3.4% | 22 | -23.4% | 9 | too few to judge |
| quarter-end | event | +2.0% | 22 | +0.7% | 9 | too few to judge |
| quarter-end | post | +14.3% | 22 | -9.0% | 9 | too few to judge |
| month-end | pre | +15.8% | 43 | +10.5% | 24 | not significant |
| month-end | event | +12.6% | 43 | +27.3% | 23 | not significant |
| month-end | post | +9.4% | 43 | +18.0% | 23 | not significant |
| FOMC decision | pre | +1.5% | 44 | -1.2% | 23 | not significant |
| FOMC decision | event | +21.6% | 44 | +18.6% | 23 | replicated |
| FOMC decision | post | +9.7% | 44 | +11.7% | 23 | not significant |
| buyback blackout turns heavy | pre |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | event |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | post |  | 0 |  | 0 | too few to judge |
| buyback window reopens | pre |  | 0 |  | 0 | too few to judge |
| buyback window reopens | event |  | 0 |  | 0 | too few to judge |
| buyback window reopens | post |  | 0 |  | 0 | too few to judge |
| scheduled drains (pooled) | pre | +1.1% | 73 | -1.6% | 43 | not significant |
| scheduled drains (pooled) | event | -1.9% | 73 | +15.7% | 43 | not significant |
| scheduled drains (pooled) | post | +7.1% | 73 | +3.1% | 43 | not significant |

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